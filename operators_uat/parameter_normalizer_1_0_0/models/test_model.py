class SenseDetail:
    def __init__(self):
        self.index_get = None
        self.index_retrieve = None
        self.llm = None
        self.std = None
        self.api = None
        self.bi = None
        self.df = None

    def to_dict(self):
        return self.__dict__


class TestMode:
    def __init__(self, sense_list):
        self.chat_id = None
        self.history = None
        self.query = None
        self.query_std = None
        self.llm_query_std = None
        self.llm_index_get = None
        self.retrieve_index = None
        self.llm_res = None
        self.time_use = None
        self.evaluate = None
        self.if_right = None
        self.sense_list = sense_list
        self.sense_detail_dict = {}

        for sense in self.sense_list:
            self.sense_detail_dict[sense] = SenseDetail()

    def to_dict(self):
        outer_dict = self.__dict__.copy()

        new_dict = {}

        for k, v in outer_dict["sense_detail_dict"].items():
            new_v = v.to_dict()
            new_dict[k] = new_v

        outer_dict["sense_detail_dict"] = new_dict

        return outer_dict


if __name__ == "__main__":
    index_list = ['ncma_index', 'ty_index', 'cwfx_index']

    test_sense = SenseDetail()

    test_sense.index = ['123', '345']

    test_res = TestMode(index_list)

    test_res.llm = "llm_1"

    test_res.sense_detail_dict['ncma_index'].llm = 'llm_ncma'
    test_res.sense_detail_dict['ncma_index'].bi = 'bi_ncma'

    test_res.sense_detail_dict['ty_index'].llm = 'llm_ty'
    test_res.sense_detail_dict['ty_index'].bi = 'bi_ty'

    test_res.sense_detail_dict['cwfx_index'].llm = 'llm_cwfx'
    test_res.sense_detail_dict['cwfx_index'] = test_sense

    fin = test_res.to_dict()

    print(fin)
